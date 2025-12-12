import React, { useMemo } from "react";
import PropTypes from "prop-types";
import { Pie } from "react-chartjs-2";
import {
  Chart as ChartJS,
  ArcElement,
  Tooltip,
  Legend,
  Title,
} from "chart.js";

ChartJS.register(ArcElement, Tooltip, Legend, Title);

const PieChart = ({ data, title, options }) => {
  // Validation des données
  const isValidData = data && 
                     typeof data === 'object' && 
                     Array.isArray(data.labels) && 
                     Array.isArray(data.datasets) && 
                     data.datasets.length > 0 &&
                     data.datasets.every(dataset => 
                       dataset && 
                       typeof dataset === 'object' && 
                       Array.isArray(dataset.data)
                     );

  // Ensure all data values are numbers
  let chartData = isValidData ? {...data} : {
    labels: [],
    datasets: []
  };

  if (isValidData) {
    chartData = {
      ...data,
      datasets: data.datasets.map(dataset => ({
        ...dataset,
        data: dataset.data.map(value => typeof value === 'number' ? value : 0)
      }))
    };
  }

  // Options par défaut élégantes et modernes
  const defaultOptions = useMemo(() => ({
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        position: "top",
        labels: {
          font: { size: 14 },
          padding: 16,
        },
      },
      title: {
        display: Boolean(title),
        text: title,
        font: {
          size: 20,
          weight: "bold",
        },
        padding: { top: 10, bottom: 20 },
      },
      tooltip: {
        backgroundColor: "#1f2937",
        titleColor: "#fff",
        bodyColor: "#fff",
        padding: 12,
        borderWidth: 1,
        borderColor: "#ffffff33",
        cornerRadius: 6,
      },
    },
    animation: {
      animateRotate: true,
      animateScale: true,
      duration: 900,
      easing: "easeInOutQuart",
    },
  }), [title]);

  // Fusion intelligente entre options custom et defaults
  const mergedOptions = {
    ...defaultOptions,
    ...(options || {}),
    plugins: {
      ...defaultOptions.plugins,
      ...(options?.plugins || {}),
    },
  };

  return (
    <div style={{ width: "100%", height: "350px" }}>
      <Pie data={chartData} options={mergedOptions} />
    </div>
  );
};

PieChart.propTypes = {
  data: PropTypes.object.isRequired,
  title: PropTypes.string,
  options: PropTypes.object,
};

export default PieChart;
